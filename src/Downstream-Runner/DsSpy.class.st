"
I take the place of a method in its class and remember whether it ran. The VM sends me `run:with:in:` when the method is called. I set a flag and run the real method, with no other message, so that I can spy on methods of the kernel too.

I tell which of the methods that a change touches a failing test goes through.

```smalltalk
| spy |
spy := DsSpy on: OrderedCollection >> #addFirst:.
spy dsInstall.
[ OrderedCollection new addFirst: 1 ] ensure: [ spy dsRemove ].
spy dsWasHit
```
"
Class {
	#name : 'DsSpy',
	#superclass : 'ProtoObject',
	#instVars : [
		'spiedMethod',
		'spiedClass',
		'hit'
	],
	#category : 'Downstream-Runner',
	#package : 'Downstream-Runner'
}

{ #category : 'instance creation' }
DsSpy class >> on: aCompiledMethod [
	"A spy passes `yourself` on to its method, so the usual cascade would answer the method."

	| spy |
	spy := self basicNew.
	spy dsMethod: aCompiledMethod.
	^ spy
]

{ #category : 'delegation' }
DsSpy >> doesNotUnderstand: aMessage [
	"Tools read the method dictionary and expect a method."

	^ aMessage sendTo: spiedMethod
]

{ #category : 'installation' }
DsSpy >> dsInstall [

	self dsPut: self
]

{ #category : 'initialization' }
DsSpy >> dsMethod: aCompiledMethod [

	spiedMethod := aCompiledMethod.
	spiedClass := aCompiledMethod methodClass.
	hit := false
]

{ #category : 'accessing' }
DsSpy >> dsName [

	^ '{1}>>{2}' format: {
			  spiedClass name.
			  spiedMethod selector }
]

{ #category : 'installation' }
DsSpy >> dsPut: aMethodOrSpy [
	"The method dictionary itself: compiling or announcing would change what is watched."

	spiedClass methodDict at: spiedMethod selector put: aMethodOrSpy.
	spiedMethod selector flushCache
]

{ #category : 'installation' }
DsSpy >> dsRemove [

	self dsPut: spiedMethod
]

{ #category : 'testing' }
DsSpy >> dsWasHit [

	^ hit
]

{ #category : 'evaluating' }
DsSpy >> run: aSelector with: anArray in: aReceiver [
	"The VM sends this when the method I replace is called. Any other message here could come back to me."

	hit := true.
	^ aReceiver withArgs: anArray executeMethod: spiedMethod
]
