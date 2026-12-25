"
I say what can be known about the receivers of the messages in one method, from its source alone. I describe each one with a small array:

- `self` and `super`;
- `instance Foo` and `class Foo`: a literal, a class, or a variable that is only ever assigned one of these;
- `answer aReceiver selector`: what a message answers;
- `variable name selectors`: nothing but the name of a variable and the messages that are sent to it;
- `unknown`.

I guess nothing: the program that compares two images decides what a description is worth.

```smalltalk
| receivers |
receivers := DsReceivers on: Object >> #printString slots: DsSlots new.
receivers describe: receivers ast statements last value
```
"
Class {
	#name : 'DsReceivers',
	#superclass : 'Object',
	#instVars : [
		'slots',
		'assigned',
		'sent',
		'ast'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsReceivers class >> on: aCompiledMethod slots: aDsSlots [

	^ self onTree: aCompiledMethod ast slots: aDsSlots
]

{ #category : 'instance creation' }
DsReceivers class >> onTree: aMethodNode slots: aDsSlots [

	^ self new
		  ast: aMethodNode;
		  slots: aDsSlots;
		  yourself
]

{ #category : 'accessing' }
DsReceivers >> assigned [
	"Every value that the method assigns, for each variable. `nil` is left out: it says nothing."

	^ assigned ifNil: [
			  assigned := IdentityDictionary new.
			  ast allChildren do: [ :each |
					  (each isAssignment and: [ (self isNil: each value) not ]) ifTrue: [
						  (assigned at: each variable variable ifAbsentPut: [ OrderedCollection new ]) add: each value ] ].
			  assigned ]
]

{ #category : 'accessing' }
DsReceivers >> ast [

	^ ast
]

{ #category : 'accessing' }
DsReceivers >> ast: aMethodNode [

	ast := aMethodNode
]

{ #category : 'describing' }
DsReceivers >> describe: aNode [

	^ self describe: aNode depth: 4
]

{ #category : 'describing' }
DsReceivers >> describe: aNode depth: anInteger [
	"A variable can be assigned something that is made of itself, so the depth has an end."

	anInteger = 0 ifTrue: [ ^ self unknown ].
	aNode isVariable ifTrue: [ ^ self describeVariable: aNode depth: anInteger ].
	aNode isMessage ifTrue: [
			^ {
				  'answer'.
				  (self describe: aNode receiver depth: anInteger - 1).
				  aNode selector asString } ].
	aNode isCascade ifTrue: [ ^ self describe: aNode messages last depth: anInteger ].
	aNode isAssignment ifTrue: [ ^ self describe: aNode value depth: anInteger ].
	aNode isLiteralNode ifTrue: [ ^ self instanceOf: aNode value class ].
	aNode isBlock ifTrue: [ ^ self instanceOf: BlockClosure ].
	aNode isDynamicArray ifTrue: [ ^ self instanceOf: Array ].
	^ self unknown
]

{ #category : 'describing' }
DsReceivers >> describe: aNode depth: anInteger named: aString variable: aVariable [
	"What the only value of a variable is. When that is not known, the variable still has a name and messages."

	| description |
	description := self describe: aNode depth: anInteger.
	^ (#( 'unknown' 'variable' ) includes: description first)
		  ifTrue: [ self variable: aString sent: (self sentTo: aVariable) ]
		  ifFalse: [ description ]
]

{ #category : 'describing' }
DsReceivers >> describeGlobal: aNode [
	"A name that nothing defines most likely was a class. In a package that is not loaded, it can be an instance variable."

	| value name |
	name := aNode name asString.
	value := aNode variable isUndeclaredVariable ifFalse: [ aNode variable value ].
	value ifNil: [
			^ name first isUppercase
				  ifTrue: [
						  {
							  'class'.
							  name } ]
				  ifFalse: [ self variable: name sent: (self sentTo: aNode variable) ] ].
	^ (value isKindOf: Behavior)
		  ifTrue: [
				  {
					  'class'.
					  value name asString } ]
		  ifFalse: [ self instanceOf: value class ]
]

{ #category : 'describing' }
DsReceivers >> describeVariable: aNode depth: anInteger [

	| variable values |
	(aNode isSelfVariable or: [ aNode isSuperVariable ]) ifTrue: [ ^ { aNode name asString } ].
	aNode isThisContextVariable ifTrue: [ ^ self instanceOf: Context ].
	variable := aNode variable.
	(variable isGlobalVariable or: [ variable isUndeclaredVariable ]) ifTrue: [ ^ self describeGlobal: aNode ].
	variable isInstanceVariable ifTrue: [ ^ slots describe: variable depth: anInteger ].
	values := self assigned at: variable ifAbsent: [ #(  ) ].
	^ values size = 1
		  ifTrue: [
				  self
					  describe: values first
					  depth: anInteger - 1
					  named: aNode name
					  variable: variable ]
		  ifFalse: [ self variable: aNode name sent: (self sentTo: variable) ]
]

{ #category : 'describing' }
DsReceivers >> instanceOf: aClass [

	^ {
		  'instance'.
		  aClass name asString }
]

{ #category : 'testing' }
DsReceivers >> isNil: aNode [

	^ aNode isLiteralNode and: [ aNode value isNil ]
]

{ #category : 'accessing' }
DsReceivers >> onlyValueOf: aNode [
	"What a local variable is assigned, when the method assigns it once. Nil for every other node."

	| values |
	(aNode isVariable and: [ aNode variable isTempVariable ]) ifFalse: [ ^ nil ].
	values := self assigned at: aNode variable ifAbsent: [ ^ nil ].
	^ values size = 1 ifTrue: [ values first ]
]

{ #category : 'accessing' }
DsReceivers >> sent [
	"The messages that the method sends to each variable."

	^ sent ifNil: [
			  sent := IdentityDictionary new.
			  ast allChildren do: [ :each |
					  (each isMessage and: [ each receiver isVariable ]) ifTrue: [
						  (sent at: each receiver variable ifAbsentPut: [ Set new ]) add: each selector ] ].
			  sent ]
]

{ #category : 'accessing' }
DsReceivers >> sentTo: aVariable [

	^ self sent at: aVariable ifAbsent: [ #(  ) ]
]

{ #category : 'accessing' }
DsReceivers >> slots: aDsSlots [

	slots := aDsSlots
]

{ #category : 'describing' }
DsReceivers >> unknown [

	^ { 'unknown' }
]

{ #category : 'describing' }
DsReceivers >> variable: aString sent: selectors [

	^ {
		  'variable'.
		  aString asString.
		  (selectors collect: [ :each | each asString ] as: Array) sort }
]
