"
I say what can be known about an instance variable from all the methods of the class that defines it: the one thing that they assign to it, and the messages that they send to it. I read each class once, and keep what I read, so one of me serves one package.

```smalltalk
DsSlots new describe: (Bag slotNamed: #contents) depth: 3
```
"
Class {
	#name : 'DsSlots',
	#superclass : 'Object',
	#instVars : [
		'classes'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'describing' }
DsSlots >> describe: aSlot depth: anInteger [
	"The name of an argument that is stored in the slot often says more than the name of the slot."

	| known values sent name |
	anInteger = 0 ifTrue: [ ^ #( 'unknown' ) ].
	values := OrderedCollection new.
	sent := Set new.
	(self readers: aSlot definingClass) do: [ :each |
			sent addAll: (each sentTo: aSlot).
			values addAll: ((each assigned at: aSlot ifAbsent: [ #(  ) ]) collect: [ :value | each describe: value depth: anInteger - 1 ]) ].
	known := values asSet.
	name := aSlot name.
	known size = 1 ifTrue: [
			known anyOne first = 'variable'
				ifTrue: [ name := known anyOne second ]
				ifFalse: [ known anyOne = #( 'unknown' ) ifFalse: [ ^ known anyOne ] ] ].
	^ {
		  'variable'.
		  name asString.
		  (sent collect: [ :each | each asString ] as: Array) sort }
]

{ #category : 'initialization' }
DsSlots >> initialize [

	super initialize.
	classes := IdentityDictionary new
]

{ #category : 'private' }
DsSlots >> readers: aClass [
	"What is known about each method of a class."

	^ classes at: aClass ifAbsentPut: [ aClass localMethods collect: [ :each | DsReceivers on: each slots: self ] as: Array ]
]
