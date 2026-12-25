"
I am a condition in the code of a project that asks for the version of Pharo, such as `SystemVersion current major < 14 ifTrue: [ … ]`. I say which of its branches this image does not run. What a branch for another version of Pharo names is no use of it.

I evaluate the condition, but only when it is made of globals, literals, messages, and local variables that are assigned such things once. When I cannot, I leave no branch out, and I am unsure.

```smalltalk
| source tree receivers |
source := 'old SystemVersion current major < 9 ifTrue: [ self older ]'.
tree := (OCParser parseMethod: source) doSemanticAnalysis.
receivers := DsReceivers onTree: tree slots: DsSlots new.
(DsVersionCheck on: tree statements first source: source receivers: receivers) leavesOut: 1
```
"
Class {
	#name : 'DsVersionCheck',
	#superclass : 'Object',
	#instVars : [
		'node',
		'source',
		'receivers',
		'values'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsVersionCheck class >> on: aNode source: aString receivers: aDsReceivers [

	^ self new
		  node: aNode;
		  source: aString;
		  receivers: aDsReceivers;
		  yourself
]

{ #category : 'accessing' }
DsVersionCheck >> conditionNodes [
	"The nodes of the condition, and those of what its local variables are assigned."

	| found left |
	found := IdentitySet new.
	left := OrderedCollection with: node receiver.
	[ left isEmpty ] whileFalse: [
			| next |
			next := left removeFirst.
			(found includes: next) ifFalse: [
					found add: next.
					left addAll: next children.
					(receivers onlyValueOf: next) ifNotNil: [ :value | left add: value ] ] ].
	^ found
]

{ #category : 'testing' }
DsVersionCheck >> endsMethod [
	"Whether nothing after me runs, because the branch that runs answers something."

	self isUnsure ifTrue: [ ^ false ].
	^ (1 to: node arguments size) anySatisfy: [ :index |
			  | branch |
			  branch := node arguments at: index.
			  (self leavesOut: index) not and: [
				  branch isBlock and: [ branch body statements isNotEmpty and: [ branch body statements last isReturn ] ] ] ]
]

{ #category : 'evaluating' }
DsVersionCheck >> evaluate [

	| answer |
	(self conditionNodes allSatisfy: [ :each |
		 each isVariable not or: [ each variable isGlobalVariable or: [ (receivers onlyValueOf: each) isNotNil ] ] ]) ifFalse: [ ^ nil ].
	answer := [ self class compiler evaluate: (self textOf: node receiver depth: 5) ]
		          on: Error , Deprecation
		          do: [ :ex | ex isResumable ifTrue: [ ex resume ] ].
	^ (#( true false ) includes: answer) ifTrue: [ answer ]
]

{ #category : 'testing' }
DsVersionCheck >> isAboutVersion: aNode [
	"Many things have a version. Only the one of the system counts."

	aNode isVariable ifTrue: [ ^ aNode name asString = 'SystemVersion' ].
	^ aNode isMessage and: [ (#( #version #lastUpdateString ) includes: aNode selector) and: [ self isSystem: aNode receiver ] ]
]

{ #category : 'testing' }
DsVersionCheck >> isSystem: aNode [
	"Whether the node is the image, such as `Smalltalk` or `Smalltalk image`."

	aNode isMessage ifTrue: [ ^ self isSystem: aNode receiver ].
	^ aNode isVariable and: [ #( 'Smalltalk' 'SmalltalkImage' ) includes: aNode name asString ]
]

{ #category : 'testing' }
DsVersionCheck >> isUnsure [
	"Whether nothing says which branch this image runs."

	^ self value isNil
]

{ #category : 'testing' }
DsVersionCheck >> isVersionCheck [
	"Whether my node is a condition, and asks for the version of Pharo."

	^ node isMessage and: [
			  (#( #ifTrue: #ifFalse: #ifTrue:ifFalse: #ifFalse:ifTrue: #and: #or: ) includes: node selector) and: [
				  self conditionNodes anySatisfy: [ :each | self isAboutVersion: each ] ] ]
]

{ #category : 'testing' }
DsVersionCheck >> leavesOut: anInteger [
	"Whether this image surely does not run the argument at this index."

	| keyword |
	self isUnsure ifTrue: [ ^ false ].
	keyword := (node selector substrings: ':') at: anInteger.
	^ self value ~= (#( 'ifTrue' 'and' ) includes: keyword)
]

{ #category : 'accessing' }
DsVersionCheck >> node: aNode [

	node := aNode
]

{ #category : 'accessing' }
DsVersionCheck >> receivers: aDsReceivers [

	receivers := aDsReceivers
]

{ #category : 'accessing' }
DsVersionCheck >> source: aString [

	source := aString
]

{ #category : 'evaluating' }
DsVersionCheck >> textOf: aNode depth: anInteger [
	"The source of an expression, with what each local variable is assigned in its place. A variable can be made of itself, so the depth has an end."

	| variables position |
	anInteger = 0 ifTrue: [ ^ 'nil' ].
	variables := IdentitySet new.
	aNode nodesDo: [ :each | (receivers onlyValueOf: each) ifNotNil: [ variables add: each ] ].
	position := aNode start.
	^ String streamContents: [ :stream |
			  (variables sorted: [ :a :b | a start < b start ]) do: [ :each |
					  stream
						  nextPutAll: (source copyFrom: position to: each start - 1);
						  nextPut: $(;
						  nextPutAll: (self textOf: (receivers onlyValueOf: each) depth: anInteger - 1);
						  nextPut: $).
					  position := each stop + 1 ].
			  stream nextPutAll: (source copyFrom: position to: aNode stop) ]
]

{ #category : 'evaluating' }
DsVersionCheck >> value [
	"Answer true, false, or nil when it cannot be told."

	values ifNil: [ values := { self evaluate } ].
	^ values first
]
